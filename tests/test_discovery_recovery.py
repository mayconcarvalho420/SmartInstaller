import sys
import unittest
from pathlib import Path
from collections import Counter
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import scanner as s


class RecoveryTests(unittest.TestCase):
    @patch.object(s.time,'sleep')
    @patch.object(s,'local_ptr')
    @patch.object(s,'direct_services',return_value=({'_androidtvremote._tcp.local'},Counter({'mdns_servicos_respondeu':1})))
    @patch.object(s,'icmp_echo',return_value=('timeout',None))
    def test_android_without_ping(self, ping, mdns, ptr, sleep):
        ip, ids, ev, counts=s.recover_host('192.168.1.2','192.168.1.8')
        self.assertEqual(ping.call_count,2)
        self.assertEqual(counts['hosts_recuperados'],1)
        self.assertEqual(counts['icmp_respondeu'],0)
        self.assertIn('Android',s.classify(ids,ev,[]))
        ptr.assert_not_called()

    @patch.object(s.time,'sleep')
    @patch.object(s,'local_ptr',return_value=([], 'timeout'))
    @patch.object(s,'direct_services',return_value=(set(),Counter()))
    @patch.object(s,'icmp_echo',return_value=('timeout',None))
    def test_silent_host_not_invented(self,ping,mdns,ptr,sleep):
        _,ids,ev,counts=s.recover_host('192.168.1.2','192.168.1.8')
        self.assertFalse(ids or ev)
        self.assertEqual(counts['hosts_recuperados'],0)

    @patch.object(s.time,'sleep')
    @patch.object(s,'direct_services',return_value=(set(),Counter()))
    @patch.object(s,'icmp_echo',side_effect=[('timeout',None),('respondeu',25)])
    def test_third_attempt(self,ping,mdns,sleep):
        _,_,ev,counts=s.recover_host('192.168.1.2','192.168.1.8')
        self.assertEqual(counts['icmp_respondeu'],1)
        self.assertIn('tentativa 3',ev[0])

    def test_roku_stays_identified(self):
        self.assertIn('Roku detectado',s.classify([('SSDP unicast','Roku','Não informado','Não informado','Roku OS (anunciado)')],[],[]))

if __name__=='__main__':
    unittest.main()
